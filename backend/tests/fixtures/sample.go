package main

import "fmt"

func Hello() string {
	return fmt.Sprint("hello")
}

type Server struct{}

func (s *Server) Run() error {
	return nil
}
